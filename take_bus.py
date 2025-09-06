import geopandas as gpd
import pandas as pd
import numpy as np
from sklearn.neighbors import NearestNeighbors
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
import requests
import json

def search_address_for_geocode(address):
    """S."""

    search_val = address
    url = "https://www.onemap.gov.sg/api/common/elastic/search?searchVal=" + search_val + "&returnGeom=Y&getAddrDetails=Y&pageNum=1"
    headers = {"Authorization": "Bearer **********************"}
    response1 = requests.get(url, headers=headers).json()

    data = {
        "name": ["REVENUE HOUSE", response1['results'][0]['SEARCHVAL']],
        "lat": [1.31951800264427, float(response1['results'][0]['LATITUDE'])],
        "lon": [103.842154838338, float(response1['results'][0]['LONGITUDE'])]
    }
    df = pd.DataFrame(data)

    # Create geometry column from lon/lat
    geometry = [Point(xy) for xy in zip(df["lon"], df["lat"])] 
    gdf = gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")
    return gdf

def load_busstops_shapefile(shapefile_path="BusStopLocation_Apr2025/BusStopLocation_Apr2025/BusStop.shp"):
    gdf_busstops = gpd.read_file(shapefile_path)
    return gdf_busstops

def make_busstops(directory = "bus_services.json"):

    with open('bus_services.json') as f:
        bus_services = json.load(f)

    bus_stops = {}

    for buses in bus_services.keys():
        for stops in bus_services[buses]['routes'][0]:
            #if bus_stops does not have stops as key, create it with empty list
            if stops not in bus_stops:
                bus_stops[stops] = []
            bus_stops[stops].append(buses)
        if len(bus_services[buses]['routes'] ) > 1:
            for stops in bus_services[buses]['routes'][1]:
                #if bus_stops does not have stops as key, create it with empty list
                if stops not in bus_stops:
                    bus_stops[stops] = []
                bus_stops[stops].append(buses)

    return bus_stops

def nearest_k_bus_stops(input_gdf, busstop_gdf, k=5):

    # Project to meters for accurate distance calculations
    gdf_point = input_gdf.to_crs(epsg=3857)
    gdf_bus = busstop_gdf.to_crs(epsg=3857)
    
    points = np.array(list(gdf_point.geometry.apply(lambda geom: (geom.x, geom.y))))
    bus_stops = np.array(list(gdf_bus.geometry.apply(lambda geom: (geom.x, geom.y))))

    nbrs = NearestNeighbors(n_neighbors=k).fit(bus_stops)
    distances, indices = nbrs.kneighbors(points)

    # Build tidy DataFrame with k-nearest bus stops for each point
    results = []
    for i, (dists, idxs) in enumerate(zip(distances, indices)):
        point_info = gdf_point.iloc[i]
        for dist, idx in zip(dists, idxs):
            bus_info = gdf_bus.iloc[idx]
            results.append({
                'point_index': point_info.name,
                'point_geometry': point_info.geometry,
                # Add more attributes from gdf_point if desired
                'bus_stop_index': bus_info.name,
                'bus_stop_geometry': bus_info.geometry,
                'BUS_STOP_N': bus_info['BUS_STOP_N'],  # Retain BUS_STOP_N column
                # Add more attributes from gdf_bus if desired
                'distance': dist,
            })

    nearest_bus_df = pd.DataFrame(results)

    # Optionally, convert to GeoDataFrame for spatial operations
    nearest_bus_gdf = gpd.GeoDataFrame(
        nearest_bus_df,
        geometry='point_geometry',  # or 'bus_stop_geometry' as needed
        crs=gdf_point.crs
    )

    return nearest_bus_gdf, nearest_bus_df

def take_the_bus(location, bus_stops, gdf_busstops, k=5):
    """ Check if there is a direct bus from Revenue House to the given location. 
    Location can be an address or postal code.
    Bus Stops is a dictionary of bus stop names and the buses that go there.
    GDF_BusStops is a GeoDataFrame of bus stop locations.
    k is the number of nearest bus stops to consider.
    """

    search1 = location

    print("Is there a direct bus from Revenue House to " + search1 + "?")
    print()

    gdf = search_address_for_geocode(search1)
    gdf_k,df_k = nearest_k_bus_stops(gdf, gdf_busstops, k)

    # POINT 0 BUSES
    point0_buses = []
    for bus_stop in gdf_k.loc[gdf_k['point_index'] == 0]['BUS_STOP_N'].values.tolist():
        point0_buses.extend(bus_stops[bus_stop])
    point1_buses = []
    for bus_stop in gdf_k.loc[gdf_k['point_index'] == 1]['BUS_STOP_N'].values.tolist():
        point1_buses.extend(bus_stops[bus_stop])

    #see intersect of point0_buses and point1_buses

    insect = set(point0_buses).intersection(set(point1_buses))
    if len(insect) > 0:
        print("Yes, there is a direct bus from Revenue House to " + search1 + ".")
        print('The buses that go to both points are:')
        print(set(point0_buses).intersection(set(point1_buses)) )
    else:
        print("No, there is no direct bus from Revenue House to " + search1 + ".")
        print('The buses that go to Revenue House are:')
        print(set(point0_buses))
        print('The buses that go to ' + search1 + ' are:')
        print(set(point1_buses))