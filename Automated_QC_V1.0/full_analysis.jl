using Images, ImageFeatures, FileIO, Plots, ImageComponentAnalysis
using Statistics, StatsBase, HDF5
using Printf
using DRASTIC

function pitch_distribution(filepath::AbstractString, outdir::AbstractString, is_full_anode::Bool, angle = 0.)
    crp_id = splitpath(outdir)[end]
    
    calib = 29.93
    pitch_tolerances = Dict(0. => 5.07, 30. => 2.93, 60. => 5.07, 90. => 2.93, 120. => 5.07, 150. => 2.93) 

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

    searchdir(path, key) = filter(x->occursin(key,x), readdir(path, join=true))
    photo_list = searchdir(input_dir, r".png")
    photo_list = filter!(x->!occursin("bin",x), photo_list)
    photo_list = filter!(x->!occursin("degrees",x), photo_list)
    photo_list = filter!(x->!occursin("calib",x), photo_list)
    
    
    for angle_p in angle_list
        results_path = joinpath(output_dir, "deg$(string(Int(angle_p)))_results_readbin.h5")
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