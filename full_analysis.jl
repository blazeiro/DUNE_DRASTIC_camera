using Images, ImageFeatures, FileIO, Plots, ImageComponentAnalysis
using Statistics, StatsBase, HDF5
using Printf
using DRASTIC
using Gtk4, Gtk4.GLib

function pitch_distribution(filepath::AbstractString, outdir::AbstractString, is_full_anode::Bool, angle = 0.)
    crp_id = splitpath(outdir)[end]
    
    calib = 29.93
    pitch_tolerances = Dict(0. => 2.93, 30. => 5.07, 60. => 2.93, 90. => 5.07, 120. => 2.93, 150. => 5.07) # the old values are flipped 

    pitch_data = []
    diameter_data = []
    if !is_full_anode
        results = h5read(filepath,"Pitch")
    else
        n_photos_x = 23
        n_photos_y = 10
        
        names_x = [@sprintf("%02d", i) for i in 0:n_photos_x]
        names_y = [@sprintf("%02d", i) for i in 0:n_photos_y]
        
        for x in names_x
            for y in names_y
                results_p = h5read(filepath, "Pitch_x$(x)_y$(y)")
                new_results_p = [results_p[:,1] results_p[:,2] results_p[:,3]]
                results_d = h5read(filepath, "Diameter_x$(x)_y$(y)")
                new_results_d = [results_d[:,1] results_d[:,2] results_d[:,3]]
                
                push!(pitch_data, new_results_p)
                push!(diameter_data, new_results_d)
            end
        end
    end

    pitch = vcat(pitch_data...)
    diameter = vcat(diameter_data...)
    diameter = diameter/calib

    μ_d = round(mean(diameter[:,3]),digits=3)
    σ_d = round(std(diameter[:,3]),digits=3)
    #we make a histogram of the obtained values
    h_diameter = fit(Histogram,diameter[:,3],1.2:0.01:3.8)
    #we plot the histogram
    plot(h_diameter,st=:step,label="μ = $(μ_d)mm, σ = $(σ_d) mm",xlabel="d [mm]",legend=:topright,framestyle = :box)
    vline!([μ_d], linestyle=:dash, color=:purple, label="Mean diameter")
    vspan!([2.4-0.003,2.4+0.003], alpha=0.3, color=:green,label="Expected diameter range")
    title!(crp_id)
    savefig(joinpath(outdir, "diameter_deg$(Int(angle)).png"))

    #we compute the mean and sigma
    μ = round(mean(pitch[:,3]),digits=3)
    σ = round(std(pitch[:,3]),digits=3)
    #we make a histogram
    h_pitch = fit(Histogram,pitch[:,3],μ-0.5:0.01:μ+0.5)
    #we plot the histogram
    plot(h_pitch,st=:step,label="μ = $(μ)mm, σ = $(σ) mm",xlabel="pitch [mm]",legend=:topleft)
    vspan!([pitch_tolerances[angle]-0.003, pitch_tolerances[angle]+0.003], alpha=0.3, color=:green,label="Expected pitch range")
    vline!([μ], linestyle=:dash, color=:purple, label="Mean pitch")
    title!(crp_id)
    savefig(joinpath(outdir, "pitch_deg$(Int(angle)).png"))

    # absolute deviation from expected value
    exp_val = pitch_tolerances[angle]
    abs_pitch_dev = abs.(pitch[:,3] .-exp_val)
    μ_1 = round(mean(abs_pitch_dev),digits=3)
    σ_1 = round(std(abs_pitch_dev),digits=3)

    abs_dev_h_pitch = fit(Histogram,abs_pitch_dev,μ_1-0.2:0.01:μ_1+0.2)
    plot(abs_dev_h_pitch,st=:step,label="μ = $(μ_1)mm, σ = $(σ_1) mm",xlabel="absolute deviation from expected pitch [mm]",legend=:topleft)
    vline!([0], label="Expected pitch $(pitch_tolerances[angle]), normalized")
    title!(crp_id)
    savefig(joinpath(outdir, "pitch_deg$(Int(angle))_absdev.png"))

end

function merged_pitch(input_dir::AbstractString, output_dir::AbstractString, angle_list::Array)
    calibration = 29.93
    redefined_angles = Dict(0. => 30, 30. => 60, 60. => 90, 90. => 120, 120. => 150, 150. => 0) # instead of rotating the angles, we simply redefine them

    searchdir(path, key) = filter(x->occursin(key,x), readdir(path, join=true))
    photo_list = searchdir(input_dir, r".png")
    photo_list = filter!(x->!occursin("bin",x), photo_list)
    photo_list = filter!(x->!occursin("degrees",x), photo_list)
    photo_list = filter!(x->!occursin("calib",x), photo_list)
    photo_list = filter!(x->!occursin("deg",x), photo_list)
    
    
    for angle_p in angle_list
        results_path = joinpath(output_dir, "deg$(string(redefined_angles[angle_p])))_results.h5")
        h5open(results_path, "w") do file
            for photo_path in photo_list
                pname = splitext(basename(photo_path))[1]
                cat_name = pname[end-6:end]
                p,μ,d = indiv_photo_analysis(photo_path,calibration,angle_p,read_binary=true)
                write(file, "Pitch_$(cat_name)", p)
                write(file, "Diameter_$(cat_name)", d)
                #print(p)
            end     
        end
    end
end

#file = h5open("/Users/CRP-HERO/Documents/AnodeQC/161126_full_anode_test/test/deg0_results.h5", "r")
#print(keys(file))

#merged_pitch("/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUa_Shield_D05500300002-00001/", "/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUa_Shield_D05500300002-00001/", [0.,30.,60.,90.,120.,150.])
#pitch_distribution("/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUa_Collection_D05500300001-00002/deg0_results.h5", "/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUa_Collection_D05500300001-00002/", true, 0.)

directories_left = ["/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUa_Collection_D05500300001-00002/", "/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUa_Shield_D05500300002-00001", "/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUb_Collection_D05500300001-00003", "/Users/CRP-HERO/Documents/AnodeQC/CRP9/CRUb_Shield_D05500300002-00002"]  
angles = [0., 30., 60., 90., 120., 150.]

for directory in directories_left
    #merged_pitch(directory, directory, angles)
    for angle in angles
        result_path = joinpath(directory,"deg$(Int(angle))_results.h5")
        pitch_distribution(result_path,directory,true,angle)
    end
end

function on_state_changed(a,v)
    Gtk4.GLib.set_state(a,v)
    b = v[Bool]
end

function on_new_clicked(a,v)
    new_window()
end

function on_run_clicked()
    print("run")
end

function new_window()
    window = GtkApplicationWindow(app, "")
    id = Gtk4.id(window)
    window.title = "Analysis GUI v$id"
    window.default_height = 600
    window.default_width = 900

    grid = GtkGrid()
    grid.column_spacing = 8
    grid.row_spacing = 8

    button_box = GtkBox(:v)
    push!(window, button_box)

    function on_close_clicked(a,v)
        destroy(window)
    end

    start_button = GtkButton("Run")
    use_old_binary = GtkToggleButton("Use existing binarised photos")
    merge_data = GtkToggleButton("Merge data into one H5 file")
    make_hist = GtkToggleButton("Create histograms")

    use_old_binary.action_name = "app.toggle1"
    merge_data.action_name = "app.toggle2"
    make_hist.action_name = "app.toggle3"

    picture = GtkPicture()
    picture_placeholder = GtkButton("picture placeholder")

    browse = GtkButton("Browse...")
    path_entry = GtkEntry()

    signal_connect(browse, "clicked") do _
        open_dialog("Select results folder", window; select_folder = true) do dir
            if isdir(dir)
                path_entry.text = dir
            end
        end
    end

    path_entry.hexpand = true
    picture.vexpand = true
    grid[1,1] = browse
    grid[2,1] = path_entry
    grid[1:2,3] = picture_placeholder
    grid[8,1] = start_button
    grid[8,2] = use_old_binary
    grid[8,3] = merge_data
    grid[8,4] = make_hist

    window[] = grid

    show(window)
end

# callback to be called when application is "activated"
function activate_cb(app)
    add_action(GActionMap(app),"new_window",on_new_clicked)
    add_stateful_action(GActionMap(app), "toggle1", false, on_state_changed)
    add_stateful_action(GActionMap(app), "toggle2", false, on_state_changed)
    add_stateful_action(GActionMap(app), "toggle3", false, on_state_changed)

    new_window()
end

# create application -- argument is the application id, which is optional
app = GtkApplication("julia.gtk4.example")

Gtk4.signal_connect(activate_cb, app, :activate)

# When all windows are closed, loop automatically stops running and program exits (if Julia is not run interactively)

#if isinteractive()
#    Gtk4.GLib.stop_main_loop()  # g_application_run will run the loop
#    t = schedule(Task(()->Gtk4.run(app)))
#else
#    Gtk4.run(app)
#end