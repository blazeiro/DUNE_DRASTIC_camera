using Images, ImageFeatures, FileIO, Plots, ImageComponentAnalysis
using Statistics, StatsBase, HDF5
using DRASTIC

function test(img_path::AbstractString)
    print("1")
    return img_path
end

function photo_analysis(photo_path::AbstractString)
    # temporarily hard-coded parameters
    calib = 29.866
    min_area_hole = π*(calib*1.9/2)^2
    max_area_hole = π*(calib*3.0/2)^2
    
    print("Beginning photo analysis\n")
    pcb_type = "test_pcb_type"

    testing_img_alba = load(photo_path)
    div_img, indexv = divide_img_sq(testing_img_alba,448);
    d_selection = []
    for section in div_img 
        gray_img = Gray.(section)
        # 2. Gaussian Blur to reduce noise
        #se = standard_cube(2) # Structuring element
        #blurred = top_hat(gray_img) # Highlights dark structures on bright backgrounds
        blurred = imfilter(gray_img, Kernel.gaussian(2))
        window_size = 109  #1.5*63 adjust depending on hole size (must be odd number)
        percentage  = 15.0
        #binary_section = .!Bool.(binarize(blurred, Otsu()))
        binary_section = .!Bool.(binarize(blurred, AdaptiveThreshold(percentage = percentage, window_size = window_size)))
        #binary_section = .!Bool.(binarize(blurred, AdaptiveThreshold(percentage = 15, window_size = 31)))
        push!(d_selection,binary_section)
    end
    #We merge all sections
    full_bin = merge_divided_binary_img(d_selection,indexv)
    full_bin = full_bin[end:-1:1,:]
    results = get_holes_basic_info(full_bin,min_area_hole,max_area_hole)
    print(isempty(results))
    p = get_pitch(results,calib,0.2)
    #println(results)
    #We use the name of the photo to use in the h5 file with the results
    pname = photo_path[end-10:end-4]
    println(pname)
    #println("b4 hdf5")
    saved_path = "./my_result_QC_Proto_$(pcb_type)_photo_$(pname).h5"
    h5open("./my_result_QC_Proto_$(pcb_type)_photo_$(pname).h5", "w") do file
        write(file, "Diameter", results)
        write(file, "Pitch", p)
        #print("hdf5 writing")
    end
    print("analysis done, hdf5 returning\n")
    return saved_path
end

function indiv_photo_analysis_old(photo_path::AbstractString)
    print("Starting individual photo analysis: $photo_path \n")
    # temporarily hard-coded parameters
    calib = 29.93 #29.93 #26.866
    min_area_hole = π*(calib*1.5/2)^2
    max_area_hole = π*(calib*2.9/2)^2
    
    print("Beginning photo analysis\n")
    pcb_type = "test_pcb_type"

    testing_img_alba = load(photo_path)
    div_img, indexv = divide_img_sq(testing_img_alba,448);
    d_selection = []
    for section in div_img 
        gray_img = Gray.(section)
        # 2. Gaussian Blur to reduce noise
        #se = standard_cube(2) # Structuring element
        #blurred = top_hat(gray_img) # Highlights dark structures on bright backgrounds
        blurred = imfilter(gray_img, Kernel.gaussian(2))
        window_size = 109  #1.5*63 adjust depending on hole size (must be odd number)
        percentage  = 15.0
        #binary_section = .!Bool.(binarize(blurred, Otsu()))
        binary_section = .!Bool.(binarize(blurred, AdaptiveThreshold(percentage = percentage, window_size = window_size)))
        #binary_section = .!Bool.(binarize(blurred, AdaptiveThreshold(percentage = 15, window_size = 31)))
        push!(d_selection,binary_section)
    end
    #We merge all sections
    full_bin = merge_divided_binary_img(d_selection,indexv)
    full_bin = full_bin[end:-1:1,:]
    results = get_holes_basic_info(full_bin,min_area_hole,max_area_hole)
    #print(isempty(results))
    p = get_pitch(results,calib,0.4)
    
    pname = photo_path[end-10:end-4] #end-10:end-4

    #Here we plot the distribution of the obtained diameters
    #result = filter(x-> 2.0< x < 2.8,results[:,3]/calib)
    #we compute mean and sigma
    #μ = round(mean(result),digits=3)
    #σ = round(std(result),digits=3)
    #we make a histogram of the obtained values
    #h_diameter = fit(Histogram,result,1.2:0.01:2.8)
    #we plot the histogram
    #plot(h_diameter,st=:step,label="μ = $(μ)mm, σ = $(σ) mm",xlabel="d [mm]",legend=:topright);
    μ = mean(p[:,3])
    p = p[p[:,3] .< (μ + 0.4),:]
    p = p[p[:,3] .> (μ - 0.4),:]
    μ = mean(p[:,3])
    #scatter(results[:,1]/calib,results[:,2]/calib,marker_z = results[:,3]/calib,label="",xlabel="x[mm]",ylabel="y[mm]",clims=(μ -0.2,μ+0.2),colorbar_title ="pitch [mm]",framestyle = :box)
    #scatter(p[:,1]/calib,p[:,2]/calib,marker_z = p[:,3],label="",xlabel="x[mm]",ylabel="y[mm]",clims=(μ -0.2,μ+0.2),colorbar_title ="pitch [mm]",framestyle = :box)
    
    scatter(results[:,1]/calib, results[:,2]/calib,xlabel="x[mm]",ylabel="y[mm]")
    saved_path = "$(pname)_test_result.png"
    savefig(saved_path)



    """h5open("$(pname)_results.h5", "w") do file
        write(file, "Diameter", results)
        #write(file, "Pitch", p)
    end"""

    return saved_path
end

function plot_pitch_map(p, μ, pixel_per_mm, pitch_dir_angle, photo_path::AbstractString;
                        outdir::AbstractString = ".", save::Bool = true)
    # "150" for whole angles (as before), "150.5" otherwise
    angle_str = isinteger(pitch_dir_angle) ? string(Int(pitch_dir_angle)) :
                                             string(round(pitch_dir_angle, digits = 1))
    pname = splitext(basename(photo_path))[1]

    fig = plot(title = "Pitch at $(angle_str) degrees", framestyle = :box, aspect_ratio=:equal,xlims=(0,maximum(p[:, 1]/pixel_per_mm)),ylims=(0,maximum(p[:, 2]/pixel_per_mm)),
               xlabel = "x[mm]", ylabel = "y[mm]")
    scatter!(fig, p[:, 1]/pixel_per_mm, p[:, 2]/pixel_per_mm, marker_z = p[:, 3],
             label = "", clims = (μ - 0.2, μ + 0.2), colorbar_title = "pitch [mm]")

    saved_path = joinpath(outdir, "$(pname)_pitch_at$(angle_str)_degrees.png")
    if save
        mkpath(outdir)
        savefig(fig, saved_path)
    end
    return saved_path
end

function indiv_photo_analysis_new(photo_path::AbstractString, outdir::AbstractString)
    pname = splitext(basename(photo_path))[1]
    angle_p=60.
    calibration = 29.93
    p,μ,d = indiv_photo_analysis(photo_path,calibration,angle_p)

    results_path = joinpath(outdir, "$(pname)_deg$(string(Int(angle_p)))_results.h5")
    h5open(results_path, "w") do file
        write(file, "Diameter", d)
        write(file, "Pitch", p)
    end

    saved = plot_pitch_map(p,μ,calibration,angle_p,photo_path;outdir)
    return saved
end